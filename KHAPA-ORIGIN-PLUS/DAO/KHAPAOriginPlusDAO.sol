// SPDX-License-Identifier: MIT
// KHAPA ORIGIN PLUS CO., LTD.
// บริษัท คหาปนะ ออริจิน พลัส จำกัด
// Owner: อารัญ คหาปนะ
// Token: EXCLUSIVE-RIGHT-AKH-20261009-0F37B5
// TITAN-AUTH-001 | 0F37B5
pragma solidity ^0.8.20;

contract KHAPAOriginPlus {
    address public owner;
    string public constant EXCLUSIVE_TOKEN = "EXCLUSIVE-RIGHT-AKH-20261009-0F37B5";
    string public companyName = "KHAPA ORIGIN PLUS CO., LTD.";
    string public companyNameTH = "บริษัท คหาปนะ ออริจิน พลัส จำกัด";
    uint256 public totalShares = 100000;
    uint256 public sharePrice = 10;
    string public titanAuth = "TITAN-AUTH-001";
    string public code = "0F37B5";

    mapping(address => uint256) public shares;
    mapping(address => bool) public isShareholder;
    address[] public shareholders;

    struct Proposal {
        uint256 id;
        string description;
        uint256 votesFor;
        uint256 votesAgainst;
        uint256 votesAbstain;
        bool executed;
        uint256 deadline;
    }
    Proposal[] public proposals;

    struct Meeting {
        uint256 id;
        string meetingType;
        string date;
        string agenda;
        string minutes;
        bool done;
    }
    Meeting[] public meetings;

    event Transfer(address indexed from, address indexed to, uint256 amount);
    event DividendDistributed(uint256 totalAmount);
    event Voted(address indexed voter, uint256 proposalId, bool support);
    event ProposalCreated(uint256 id, string description);
    event MeetingCreated(uint256 id, string meetingType, string date);

    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner อารัญ คหาปนะ");
        _;
    }
    modifier onlyShareholder() {
        require(isShareholder[msg.sender], "Only shareholder");
        _;
    }

    constructor() {
        owner = msg.sender;
        shares[owner] = 99800;
        isShareholder[owner] = true;
        shareholders.push(owner);
    }

    function transferShares(address to, uint256 amount) public onlyShareholder {
        require(shares[msg.sender] >= amount, "Insufficient shares");
        shares[msg.sender] -= amount;
        shares[to] += amount;
        if (!isShareholder[to]) {
            isShareholder[to] = true;
            shareholders.push(to);
        }
        emit Transfer(msg.sender, to, amount);
    }

    function distributeDividend() public payable onlyOwner {
        require(msg.value > 0, "No dividend");
        for (uint i=0;i<shareholders.length;i++) {
            address holder = shareholders[i];
            uint256 dividend = (msg.value * shares[holder]) / totalShares;
            payable(holder).transfer(dividend);
        }
        emit DividendDistributed(msg.value);
    }

    function createProposal(string memory description) public onlyOwner returns (uint256) {
        uint256 id = proposals.length;
        proposals.push(Proposal({id:id, description:description, votesFor:0, votesAgainst:0, votesAbstain:0, executed:false, deadline:block.timestamp + 7 days}));
        emit ProposalCreated(id, description);
        return id;
    }

    function vote(uint256 proposalId, uint8 choice) public onlyShareholder {
        require(proposalId < proposals.length, "Invalid proposal");
        require(block.timestamp < proposals[proposalId].deadline, "Voting ended");
        uint256 w = shares[msg.sender];
        if (choice==1) proposals[proposalId].votesFor += w;
        else if (choice==0) proposals[proposalId].votesAgainst += w;
        else proposals[proposalId].votesAbstain += w;
        emit Voted(msg.sender, proposalId, choice==1);
    }

    function createMeeting(string memory meetingType, string memory date, string memory agenda) public onlyOwner returns (uint256) {
        uint256 id = meetings.length;
        meetings.push(Meeting({id:id, meetingType:meetingType, date:date, agenda:agenda, minutes:"", done:false}));
        emit MeetingCreated(id, meetingType, date);
        return id;
    }

    function setMinutes(uint256 meetingId, string memory minutes) public onlyOwner {
        meetings[meetingId].minutes = minutes;
        meetings[meetingId].done = true;
    }

    function getShareholderInfo(address holder) public view returns (uint256, bool) {
        return (shares[holder], isShareholder[holder]);
    }
}
